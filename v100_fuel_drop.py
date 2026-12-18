"""which OSM pieces the v100 forecourts replace: ways mostly inside the polygon, the fuel areas, buildings that overlap canopy / shop; and an overlay on the photo crops -> cache_v100/crops/plan_<name>.jpg"""
import json, sys, math
sys.path[:0] = [".", "vendor"]
import numpy as np, fuel_sites, v100_fuel as V
fuel_sites.SITES.clear(); fuel_sites.SITES.update(V.SITES)
import fuel as FU, roadnet as NET
from pyproj import Transformer
from PIL import Image, ImageDraw
F = Transformer.from_crs(4326, 32633, always_xy=True); E = {}
crop = lambda n: n
for n, s in V.SITES.items():
    r = s["region"]; E.setdefault(r, json.load(open("cache_%s/osm_area.json" % r, encoding="utf8"))["elements"]); P = FU.polys(n)[0]; R = FU.rects(n); out = []; links = 0
    for e in E[r]:
        t = e.get("tags") or {}; g = [p for p in e.get("geometry") or [] if p]
        if e["type"] != "way" or len(g) < 2: continue
        x, y = F.transform([p["lon"] for p in g], [p["lat"] for p in g]); Q = np.c_[x, y] - [689700, 5220500]
        if np.hypot(*(Q - s["at"]).T).min() > 110: continue
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(Q, axis=0).T))]; q = np.arange(0, L[-1], .5); q = np.c_[np.interp(q, L, Q[:, 0]), np.interp(q, L, Q[:, 1])]; f = NET.poly_sdf(q[:, 0], q[:, 1], P)
        if t.get("highway") == "service" and (f < 2.0).mean() > .85: out.append((e["id"], "service"))
        elif t.get("highway") and (f < 0).any(): links += 1
        elif "building" in t or t.get("amenity") == "fuel":
            c = Q[:-1].mean(0)
            if t.get("amenity") == "fuel" or any(np.hypot(*(c - z.mean(0))) < 7 or NET.poly_sdf(*c[:, None], z)[0] < 0 for z in R): out.append((e["id"], "bld"))
    print('    "%s": (%s),   # links left %d, canopy %s' % (n, " ".join("%d," % i for i, _ in out), links, s["canopy"]))
    im = Image.open("cache_v100/crops/%s.jpg" % n); d = ImageDraw.Draw(im); I = np.linalg.inv(s["aff"][:2])
    px = lambda Z: [tuple(v) for v in (np.asarray(Z, float) - s["at"] - np.array(s["shift"]) - s["aff"][2]) @ I]
    for k in [P] + [FU._pt(n, h) for h in s.get("holes", ())]: d.line(px(np.r_[k, k[:1]]), fill=(0, 255, 0), width=4)
    for c, Z in FU.plan(n): d.line(px(Z), fill=c, width=3)
    im.crop((300, 300, 1250, 1250) if n != "vp_mol_w" else (400, 350, 1000, 950)).resize((500, 500)).save("cache_v100/crops/plan_%s.jpg" % n)
W = Image.new("RGB", (1500, 1500))
for k, n in enumerate(V.SITES): W.paste(Image.open("cache_v100/crops/plan_%s.jpg" % n), (500 * (k % 3), 500 * (k // 3)))
W.save("cache_v100/crops/plan_all.jpg", quality=90)
