"""onloop.py <region cache dir> <way id> ...: read only. For each way: distance of its points to the region's loop (route.json),
and the loop km there: is the way the loop, over it, or under it."""
import json, sys
import numpy as np
from pyproj import Transformer
tr = Transformer.from_crs(4326, 32633, always_xy=True)
d = sys.argv[1]
R = json.load(open(d + "/route.json", encoding="utf-8"))
pts = R.get("coordinates") or R.get("geometry", {}).get("coordinates") or R.get("routes", [{}])[0].get("geometry", {}).get("coordinates") if isinstance(R, dict) else R
if pts is None:
    print(type(R), list(R)[:10]); sys.exit()
pts = np.array(pts, float)
x, y = tr.transform(pts[:, 0], pts[:, 1]); L = np.c_[np.array(x) - 689700, np.array(y) - 5220500]
s = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]
E = {e["id"]: e for e in json.load(open(d + "/osm_area.json", encoding="utf-8"))["elements"] if e.get("type") == "way"}
for a in map(int, sys.argv[2:]):
    g = [p for p in E[a]["geometry"] if p]
    gx, gy = tr.transform([p["lon"] for p in g], [p["lat"] for p in g]); P = np.c_[np.array(gx) - 689700, np.array(gy) - 5220500]
    dd = [np.hypot(*(L - p).T) for p in P]
    print(a, E[a]["tags"].get("name", ""), E[a]["tags"].get("ref", ""), "dist to loop:", [round(float(q.min()), 1) for q in dd], "loop km", [round(s[int(q.argmin())] / 1000, 3) for q in dd])
