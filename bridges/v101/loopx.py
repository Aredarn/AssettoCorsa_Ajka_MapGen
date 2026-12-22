"""loopx.py: read only (v101 point 10). Per region: where a road bridge crosses OVER the loop road, where the loop runs on a
bridge over a road, and where the loop crosses itself."""
import json, sys
import numpy as np
from pyproj import Transformer
sys.path[:0] = ['.', 'bridges']
from bridges_auto import _segx, _layer
tr = Transformer.from_crs(4326, 32633, always_xy=True)
DRIVE = ("motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "service",
         "motorway_link", "trunk_link", "primary_link", "secondary_link", "tertiary_link", "track")
for reg, d in (("ajka", "cache_ajka"), ("ajka_ext", "cache_ajka_ext"), ("bakony2", "cache_bakony2"), ("papa", "cache_papa"), ("veszprem", "cache_veszprem")):
    try:
        R = json.load(open(d + "/route.json", encoding="utf-8"))
    except FileNotFoundError:
        print(reg, "no route.json"); continue
    pts = np.array(R.get("coordinates") or R["geometry"]["coordinates"] if isinstance(R, dict) else R, float)
    x, y = tr.transform(pts[:, 0], pts[:, 1]); L = np.c_[np.array(x) - 689700, np.array(y) - 5220500]
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]
    lo, hi = L.min(0) - 50, L.max(0) + 50
    print("==", reg, "loop %.1f km" % (s[-1] / 1000))
    # self crossings
    for i in range(0, len(L) - 1, 1):
        pass
    xs = _segx(L, L)
    seen = set()
    for i, t, j, u in xs:
        si, sj = s[i] + t * (s[i + 1] - s[i]), s[j] + u * (s[j + 1] - s[j])
        if abs(si - sj) < 30 or (round(min(si, sj)), round(max(si, sj))) in seen:
            continue
        seen.add((round(min(si, sj)), round(max(si, sj))))
        p = L[i] + t * (L[i + 1] - L[i])
        print("   loop crosses itself at (%.0f,%.0f): km %.3f and km %.3f" % (p[0], p[1], si / 1000, sj / 1000))
    for e in json.load(open(d + "/osm_area.json", encoding="utf-8"))["elements"]:
        t = e.get("tags", {})
        if e.get("type") != "way" or t.get("highway") not in DRIVE or t.get("bridge") in (None, "no"):
            continue
        g = [p for p in e.get("geometry") or [] if p]
        if len(g) < 2:
            continue
        gx, gy = tr.transform([p["lon"] for p in g], [p["lat"] for p in g]); P = np.c_[np.array(gx) - 689700, np.array(gy) - 5220500]
        if (P.max(0) < lo).any() or (P.min(0) > hi).any():
            continue
        dl = np.array([np.hypot(*(L - p).T).min() for p in P])
        if (dl < 3).all():
            continue                                     # the loop itself on a bridge: below
        hit = _segx(P, L)
        if hit:
            i, tt, j, u = hit[0]
            p = P[i] + tt * (P[i + 1] - P[i])
            print("   bridge OVER the loop: way %s %s %s layer %s at (%.0f,%.0f) loop km %.3f" % (e["id"], t.get("highway"), t.get("ref", ""), t.get("layer", ""), p[0], p[1], (s[j] + u * (s[j + 1] - s[j])) / 1000))
