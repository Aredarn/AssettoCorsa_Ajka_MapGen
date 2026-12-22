"""lxtest.py: read only. loop_self_bridges on the raw Veszprem route (2 m resample, flat profile): which crossings, spans"""
import json, sys, types
import numpy as np
from pyproj import Transformer
sys.path.insert(0, ".")
src = open("build_track.py", encoding="utf-8").read()
a, b = src.index("def loop_self_bridges("), src.index("def limit_grade(")
ns = {"np": np}
exec(src[a:b], ns)
tr = Transformer.from_crs(4326, 32633, always_xy=True)
R = json.load(open("cache_veszprem/route.json", encoding="utf-8"))
pts = np.array(R.get("coordinates") or R["geometry"]["coordinates"] if isinstance(R, dict) else R, float)
x, y = tr.transform(pts[:, 0], pts[:, 1]); L = np.c_[np.array(x) - 689700, np.array(y) - 5220500]
if np.hypot(*(L[0] - L[-1])) < 1: L = L[:-1]
Lc = np.vstack([L, L[:1]]); sc = np.r_[0, np.cumsum(np.hypot(*np.diff(Lc, axis=0).T))]
length = sc[-1]; s = np.arange(0, length, 2.0)
x = np.interp(s, sc, Lc[:, 0]); y = np.interp(s, sc, Lc[:, 1])
class KD:
    def find_range(self, p, r):
        d = np.hypot(x - p[0], y - p[1]); k = np.nonzero(d < r)[0]
        return [(None, int(j), float(d[j])) for j in k]
kd = KD()
x_ = x; y_ = y
# only test around the region of interest to keep it quick: candidate loop limited by a wrapper
osm = json.load(open("cache_veszprem/loop_osm.json", encoding="utf-8"))
out = ns["loop_self_bridges"](x, y, np.zeros(len(x)), s, length, 3.6, kd, osm, tr, 689700, 5220500, log=print)
for o in out:
    sp = o["span"]
    print("span samples", len(sp), "km %.3f-%.3f" % (s[sp].min() / 1000, s[sp].max() / 1000), "low", len(o["low"]), "need", o["need"])
