"""medpoles.py: read only. Mapillary utility poles and OSM minor_line poles between the carriageways of a dual corridor (dual.json), per region cache"""
import sys, os, json, glob, numpy as np
sys.path[:0] = ['.']
import dual as D
from pyproj import Transformer
tr = Transformer.from_crs(4326, 32633, always_xy=True); inv = Transformer.from_crs(32633, 4326, always_xy=True)
def loc(lo, la): a, b = tr.transform(lo, la); return a - 689700, b - 5220500
for d in ("cache_ajka", "cache", "cache_bakony2", "cache_veszprem", "cache_ajka_ext", "cache_papa"):
    P = []
    for f in ("mly_loop_features.json", "mly_open_features.json"):
        f = os.path.join(d, f)
        if not os.path.exists(f): continue
        F = json.load(open(f, encoding="utf-8")); F = F if isinstance(F, list) else F.get("features") or list(F.values())[0]
        for q in F:
            v = str(q[1]) if isinstance(q, list) else str(q.get("value") or q.get("object_value"))
            if "utility-pole" in v:
                g = q[2] if isinstance(q, list) else q.get("geometry", {}).get("coordinates")
                P.append(loc(*g))
    if not P: print(d, "none"); continue
    P = np.array(P); a, sep = D.across(P); m = a < sep / 2
    print(d, len(P), "poles; between a dual road's carriageways:", int(m.sum()), "| on / beside within 12 m:", int((a < sep / 2 + 12).sum()))
    for p, x, s in zip(P[m], a[m], sep[m]):
        lo, la = inv.transform(p[0] + 689700, p[1] + 5220500); print("   (%.0f,%.0f) %.1f m off the axis, sep %.1f  %.6f,%.6f" % (*p, x, s, la, lo))
