"""loopnear.py <cache dir> km0 km1: read only. Loop points from km0 to km1 every 50 m and their distance to the dual axis."""
import json, sys
import numpy as np
from pyproj import Transformer
tr = Transformer.from_crs(4326, 32633, always_xy=True)
R = json.load(open(sys.argv[1] + "/route.json", encoding="utf-8"))
pts = np.array(R.get("coordinates") or R["geometry"]["coordinates"] if isinstance(R, dict) else R, float)
x, y = tr.transform(pts[:, 0], pts[:, 1]); L = np.c_[np.array(x) - 689700, np.array(y) - 5220500]
s = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]
c = json.load(open("cache_shared/dual.json"))[0]; P = np.array(c["P"]); Ls = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
for k in np.arange(float(sys.argv[2]) * 1000, float(sys.argv[3]) * 1000, 50):
    p = np.array([np.interp(k, s, L[:, 0]), np.interp(k, s, L[:, 1])]); d = np.hypot(*(P - p).T); i = int(d.argmin())
    print("km %.2f (%.0f,%.0f) axis dist %.1f at s %.0f" % (k / 1000, p[0], p[1], d[i], Ls[i]))
