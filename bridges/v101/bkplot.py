"""bkplot.py: read only. The loop route and OSM roads around Burger King's interchange (Veszprem) -> bkplot.png"""
import json
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pyproj import Transformer
tr = Transformer.from_crs(4326, 32633, always_xy=True)
X0, Y0, X1, Y1 = 32450, -500, 33300, 300
R = json.load(open("cache_veszprem/route.json", encoding="utf-8"))
pts = np.array(R.get("coordinates") or R["geometry"]["coordinates"] if isinstance(R, dict) else R, float)
x, y = tr.transform(pts[:, 0], pts[:, 1]); L = np.c_[np.array(x) - 689700, np.array(y) - 5220500]
s = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]
fig, ax = plt.subplots(figsize=(10, 9.4))
for e in json.load(open("cache_veszprem/osm_area.json", encoding="utf-8"))["elements"]:
    t = e.get("tags", {})
    if e.get("type") != "way" or not t.get("highway") or t["highway"] in ("footway", "path", "steps", "cycleway", "track"):
        continue
    g = [p for p in e.get("geometry") or [] if p]
    gx, gy = tr.transform([p["lon"] for p in g], [p["lat"] for p in g]); P = np.c_[np.array(gx) - 689700, np.array(gy) - 5220500]
    if (P[:, 0].max() < X0) or P[:, 0].min() > X1 or P[:, 1].max() < Y0 or P[:, 1].min() > Y1:
        continue
    br = t.get("bridge") not in (None, "no")
    ax.plot(P[:, 0], P[:, 1], color="red" if br else "grey", lw=3 if br else 1.2)
    if br or t["highway"] in ("primary", "secondary", "primary_link"):
        m = P[len(P) // 2]
        ax.text(m[0], m[1], "%s %s" % (e["id"], t.get("ref", "")), fontsize=6)
k = (L[:, 0] > X0) & (L[:, 0] < X1) & (L[:, 1] > Y0) & (L[:, 1] < Y1)
ax.plot(L[k, 0], L[k, 1], color="blue", lw=1.0, alpha=0.8)
for q in np.nonzero(k)[0][::6]:
    ax.text(L[q, 0], L[q, 1], "%.2f" % (s[q] / 1000), fontsize=6, color="blue")
ax.set_xlim(X0, X1); ax.set_ylim(Y0, Y1); ax.set_aspect("equal"); ax.set_title("loop (blue, km) and OSM roads, bridges red")
fig.savefig("bridges/v101/bkplot.png", dpi=110)
